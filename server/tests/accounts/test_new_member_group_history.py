"""The project's rule for the group new members join, through the history (accounts.md GS-7a,
ST-1): each rule's last change from its value before to after, and a group's removal, which is
final there, while the group's row says whether it exists now. Fictional people only."""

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
    build_accounts_module,
)
from dmw.accounts.domain.permission_history import GroupChangeRecord
from dmw.accounts.domain.permission_sets import grants_of
from dmw.accounts.persistence.storage import MongoAccountRecords
from dmw.accounts.services.permission_reader import PermissionReader
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.signup_support import signup_accounts
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    create_project,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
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
async def test_the_rules_last_change_is_the_removal_of_the_group_new_members_joined(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """Walk 8 of 19 Nov: once the group was deleted, the rule's last change still read "Readers →
    Transcribers" beside a setting that said Readers. The last change of how the rule acts is
    then the group's removal, by whoever removed it and when: from the group to Readers."""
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

        last = (await rules.rules(admin, project.id)).last_changes[ProjectRuleName.NEW_MEMBER_GROUP]
        assert last.values.after.new_member_group is None
        assert last.values.before is not None
        assert last.values.before.new_member_group == group.id
        assert last.values.group_names == {group.id: "Transcribers"}
        assert (last.group_removed, last.actor, last.reason) == (True, administrator.id, "")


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
async def test_a_draft_naming_a_deleted_group_changes_no_rule_of_new_members(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """Sol, 19 Nov: a draft that sent back the group new members joined, deleted since, changed
    the stored rule without saying so. As it acts it is unchanged: sent back alone it changes
    nothing and records nothing; with another rule it records only that rule, and keeps the
    rule for new members as stored."""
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
        sent = replace(current, new_member_group=group.id)
        await rules.change(admin, project.id, sent, reason="Seminar.")
        await accounts.groups.delete(admin, group.id)

        with pytest.raises(DmwError) as unchanged:
            await rules.change(admin, project.id, sent, reason="Again.")
        assert unchanged.value.code is ErrorCode.INVALID_VALUE
        skills = not sent.personal_skills_in_shared_threads
        await rules.change(
            admin,
            project.id,
            replace(sent, personal_skills_in_shared_threads=skills),
            reason="Skills.",
        )

        events = await accounts.permission_history.history(admin, project.id, limit=50)
        reasons = [event.settings.reason for event in events if event.settings]
        assert "Again." not in reasons
        [record] = [
            event.settings
            for event in events
            if event.settings and event.settings.reason == "Skills."
        ]
        assert record.changed == {ProjectRuleName.PERSONAL_SKILLS_IN_SHARED_THREADS}
        assert record.settings.new_member_group == group.id


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_deleting_a_group_removes_its_members_inclusions_and_set(
    mongo_accounts_settings: DmwSettings, clock: ControlledClock
) -> None:
    """Sol, 19 Nov: the group's row is the one truth that it exists, so its deletion leaves no
    row that names it: no member, no project's inclusion, no set of its own."""
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        accounts = build_accounts_module(
            connection,
            mongo_accounts_settings.accounts,
            connector_hub=mongo_accounts_settings.threads.connector_hub,
            clock=clock,
            events=EventBus(),
            curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
            data_volume=ROOMY_DATA_VOLUME,
        )
        await accounts.ensure_storage_ready()
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        project = await create_project(accounts, administrator, "Fictional Diary")
        staff = await accounts.groups.create(
            admin,
            GroupName("Fictional staff"),
            project_id=None,
            parent_id=None,
            grants=grants_of(Permission.VIEW),
        )
        eda = await invite_and_accept(accounts, administrator, "eda.editor")
        await accounts.group_members.add_member(admin, staff.id, eda.id)
        await accounts.group_lists.include(admin, project.id, staff.id, {}, reason=None)

        await accounts.groups.delete(admin, staff.id)
        state = await PermissionReader(MongoAccountRecords(connection)).whole()

    assert staff.id not in state.groups
    assert staff.id not in state.members
    assert staff.id not in state.permissions
    assert (project.id, staff.id) not in state.inclusions
