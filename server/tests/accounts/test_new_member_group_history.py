"""The project's rule for the group new members join, through the history (accounts.md GS-7a,
ST-1): each rule's last change from its value before to after, and a group's removal, which is
final and from which new members join Readers for every reader of the rules. Fictional people
only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    GroupName,
    Permission,
    PermissionChange,
    ProjectRuleName,
    SystemGroup,
)
from dmw.accounts.domain.permission_history import GroupChangeRecord, PermissionEvent
from dmw.accounts.domain.permission_sets import grants_of
from dmw.accounts.persistence.permission_events import PermissionEventRepository
from dmw.accounts.persistence.permission_groups import GroupInclusionRepository
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.signup_support import signup_accounts
from tests.accounts.support import (
    create_project,
    principal_of,
    project_group,
    set_up_administrator,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts.domain.identifiers import GroupId
    from tests.accounts.support import ControlledClock


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_each_rules_last_change_names_its_value_before_and_after(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """The orchestrator, 18 Nov (walk 5, fault 8): the Rules tab's rule history said who
    changed a rule last but not what. Each rule's last change carries the rules before and
    after it, and the names its groups had then; the project's first record has none before."""
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        project = await create_project(accounts, administrator, "Fictional Charters")
        current = (await accounts.project_settings.rules(admin, project.id)).settings
        contributors = await project_group(
            accounts, administrator, project.id, SystemGroup.CONTRIBUTORS
        )
        changed = await accounts.project_settings.change(
            admin, project.id, replace(current, new_member_group=contributors), reason="A seminar."
        )

        group = changed.last_changes[ProjectRuleName.NEW_MEMBER_GROUP]
        assert (group.values.before, group.values.after) == (current, changed.settings)
        assert group.values.group_names == {contributors: "Contributors"}
        first = changed.last_changes[ProjectRuleName.PUBLISH_TO_RESEARCHSPACE]
        assert (first.values.before, first.values.after, first.reason) == (None, current, "")


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_history_derives_readers_once_the_group_new_members_join_is_removed(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """Walk 6 of 17 Nov: deleting the group new members join was silent. The orchestrator, 18
    Nov: the deletion stays one write and the rule may keep naming the group, as a new-member
    group that no longer exists means Readers; the history derives it from the group's removal.
    That removal says new members join Readers from then on, and the next change starts from
    Readers, in History and in the rule's last change; another group's removal says nothing of
    it. Sol, 18 Nov: the settings still said the deleted group; from its removal on, every
    reader of the rules says Readers. The deletion writes the records it wrote before 18 Nov,
    so a project whose group went before the deploy reads the same, with no data step."""
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        project = await create_project(accounts, administrator, "Fictional Diary")
        rules = accounts.project_settings
        current = (await rules.rules(admin, project.id)).settings
        made = [
            await accounts.groups.create(
                admin,
                GroupName(name),
                project_id=project.id,
                parent_id=None,
                grants=grants_of(Permission.VIEW),
            )
            for name in ("Transcribers", "Proofreaders")
        ]
        transcribers, proofreaders = (group.id for group in made)
        await rules.change(
            admin, project.id, replace(current, new_member_group=transcribers), reason="Seminar."
        )
        await accounts.groups.delete(admin, transcribers)
        await accounts.groups.delete(admin, proofreaders)
        assert (await rules.rules(admin, project.id)).settings.new_member_group is None
        assert (await rules.in_force(project.id)).new_member_group is None
        contributors = await project_group(
            accounts, administrator, project.id, SystemGroup.CONTRIBUTORS
        )
        later = await rules.change(
            admin, project.id, replace(current, new_member_group=contributors), reason="Term."
        )

        last = later.last_changes[ProjectRuleName.NEW_MEMBER_GROUP].values
        assert last.before is not None
        assert last.before.new_member_group is None
        assert last.after.new_member_group == contributors
        events = await accounts.permission_history.history(admin, project.id, limit=50)
        facts = await accounts.permission_history.rule_facts(admin, project.id, events)
        removed = [event for event in events if event.id in facts.new_member_group_removals]
        assert [event.group_change.group_id for event in removed if event.group_change] == [
            transcribers
        ]
        [term] = [event for event in events if event.settings and event.settings.reason == "Term."]
        assert facts.changes[term.id] == last


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_group_named_after_its_removal_stays_removed_in_the_rule_history(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """Sol, 18 Nov: the history took the newest event naming a group as proof it still existed,
    so a rename recorded after its removal brought it back. From its removal on a group is gone,
    whatever is recorded for it later: the next change of the rule starts from Readers."""
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        project = await create_project(accounts, administrator, "Fictional Diary")
        rules = accounts.project_settings
        current = (await rules.rules(admin, project.id)).settings
        group = await accounts.groups.create(
            admin,
            GroupName("Transcribers"),
            project_id=project.id,
            parent_id=None,
            grants=grants_of(Permission.VIEW),
        )
        await rules.change(
            admin, project.id, replace(current, new_member_group=group.id), reason="Seminar."
        )
        await accounts.groups.delete(admin, group.id)
        late = GroupChangeRecord(group_id=group.id, group_name="Transcribers 2027")
        await accounts.permission_history.group_recorded(
            project.id, PermissionChange.GROUP_CHANGED, late, actor=administrator.id
        )
        contributors = await project_group(
            accounts, administrator, project.id, SystemGroup.CONTRIBUTORS
        )
        later = await rules.change(
            admin, project.id, replace(current, new_member_group=contributors), reason="Term."
        )

        last = later.last_changes[ProjectRuleName.NEW_MEMBER_GROUP].values
        assert last.before is not None
        assert last.before.new_member_group is None
        events = await accounts.permission_history.history(admin, project.id, limit=50)
        facts = await accounts.permission_history.rule_facts(admin, project.id, events)
        [term] = [event for event in events if event.settings and event.settings.reason == "Term."]
        assert facts.changes[term.id] == last


@pytest.mark.mongo_integration
@pytest.mark.asyncio
@pytest.mark.parametrize("stopped_at", ["removal-record", "rows"])
async def test_a_deletion_stopped_between_its_writes_and_retried_leaves_one_removal_no_group(
    tmp_path: Path, clock: ControlledClock, monkeypatch: pytest.MonkeyPatch, stopped_at: str
) -> None:
    """Sol, 18 Nov: a deletion removed the group's rows, then recorded its removal; a stop between
    left the group gone unrecorded, and a retry failed at the missing group. Stopped at either of
    its writes and retried, a deletion leaves one removal entry and no group."""
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        project = await create_project(accounts, administrator, "Fictional Diary")
        group = await accounts.groups.create(
            admin,
            GroupName("Fictional transcribers"),
            project_id=project.id,
            parent_id=None,
            grants=grants_of(Permission.VIEW),
        )
        stops = [RuntimeError("Fictional stop")]
        if stopped_at == "removal-record":
            insert = PermissionEventRepository.insert

            async def insert_or_stop(
                self: PermissionEventRepository, event: PermissionEvent
            ) -> None:
                if stops and event.change is PermissionChange.GROUP_REMOVED:
                    raise stops.pop()
                await insert(self, event)

            monkeypatch.setattr(PermissionEventRepository, "insert", insert_or_stop)
        else:
            delete_all_of = GroupInclusionRepository.delete_all_of

            async def delete_or_stop(self: GroupInclusionRepository, group_id: GroupId) -> int:
                if stops:
                    raise stops.pop()
                return await delete_all_of(self, group_id)

            monkeypatch.setattr(GroupInclusionRepository, "delete_all_of", delete_or_stop)

        with pytest.raises(RuntimeError):
            await accounts.groups.delete(admin, group.id)
        await accounts.groups.delete(admin, group.id)

        events = await accounts.permission_history.history(admin, project.id, limit=50)
        removals = [
            event
            for event in events
            if event.change is PermissionChange.GROUP_REMOVED
            and event.group_change is not None
            and event.group_change.group_id == group.id
        ]
        assert len(removals) == 1
        with pytest.raises(DmwError) as gone:
            await accounts.groups.delete(admin, group.id)
        assert gone.value.code is ErrorCode.RESOURCE_NOT_FOUND
