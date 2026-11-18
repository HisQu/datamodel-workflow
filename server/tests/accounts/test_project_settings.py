"""The installation's settings and a project's rules (accounts.md ST-1, ST-2): the
four-eyes fact from the merge rules, the first start's record from the configuration, a
new project's first rules from the installation's defaults, changes with a reason, who
may pin a library into which project (JD-2), and the installation's core "DMW", which
only releases change (ADR-0037). Fictional people only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AccountRole,
    GroupName,
    InstallationSettingName,
    InvitationTerms,
    MergeRule,
    Permission,
    PermissionChange,
    ProjectRole,
    ProjectRuleName,
    ProjectSettings,
    SystemGroup,
)
from dmw.accounts.domain.permission_sets import grants_of
from dmw.accounts.domain.permissions import Action, ProjectResource
from dmw.accounts.domain.project_settings import executable_items_need_second_reviewer
from dmw.accounts.persistence.settings_documents import ProjectSettingsDocument
from dmw.kernel.config import ChangeKind, SelfMerge
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.signup_support import signup_accounts
from tests.accounts.support import (
    create_project,
    email,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

    from tests.accounts.support import ControlledClock


def _shipped_project_defaults(tmp_path: Path) -> ProjectSettings:
    return ProjectSettings.from_defaults(
        settings_with_local_configuration(tmp_path, "").accounts.project_defaults
    )


def _with_executable(
    settings: ProjectSettings, contributor: SelfMerge, administrator: SelfMerge
) -> ProjectSettings:
    rule = MergeRule(contributor=contributor, project_administrator=administrator)
    return replace(settings, merge_rules={**settings.merge_rules, ChangeKind.EXECUTABLE: rule})


def test_the_shipped_defaults_are_adr_0028s(tmp_path: Path) -> None:
    defaults = _shipped_project_defaults(tmp_path)
    assert defaults.merge_rules[ChangeKind.EDITORIAL].contributor is SelfMerge.ALLOWED
    assert defaults.merge_rules[ChangeKind.EXECUTABLE] == MergeRule(
        contributor=SelfMerge.ONLY_WHEN_ALONE, project_administrator=SelfMerge.ONLY_WHEN_ALONE
    )


@pytest.mark.parametrize(
    ("contributor", "administrator", "member_count", "required"),
    [
        (SelfMerge.ONLY_WHEN_ALONE, SelfMerge.ONLY_WHEN_ALONE, 1, False),
        (SelfMerge.ONLY_WHEN_ALONE, SelfMerge.ONLY_WHEN_ALONE, 2, True),
        (SelfMerge.ALLOWED, SelfMerge.ALLOWED, 3, False),
        (SelfMerge.ALLOWED, SelfMerge.NEVER, 1, True),
        (SelfMerge.ONLY_WITHOUT_OTHER_CURATOR, SelfMerge.ALLOWED, 2, True),
    ],
)
def test_the_executable_row_decides_four_eyes_by_its_stricter_value(
    tmp_path: Path,
    contributor: SelfMerge,
    administrator: SelfMerge,
    member_count: int,
    *,
    required: bool,
) -> None:
    settings = _with_executable(_shipped_project_defaults(tmp_path), contributor, administrator)
    assert executable_items_need_second_reviewer(settings, member_count=member_count) is required


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_installation_and_project_settings_change_with_a_reason(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        [first_start] = await accounts.installation_settings.history(admin, limit=10)
        assert first_start.actor is None
        assert first_start.changed == frozenset(InstallationSettingName)
        defaults = first_start.settings.new_projects

        # The installation's defaults change; only later projects start from them.
        never_alone = _with_executable(defaults, SelfMerge.NEVER, SelfMerge.NEVER)
        early = await create_project(accounts, administrator, "Fictional Charters")
        await accounts.installation_settings.change(
            admin, replace(first_start.settings, new_projects=never_alone), reason="Four eyes."
        )
        late = await create_project(accounts, administrator, "Fictional Letters")
        rules = accounts.project_settings
        assert not await rules.executable_items_need_second_reviewer(early.id)
        assert await rules.executable_items_need_second_reviewer(late.id)

        cleo = await invite_and_accept(accounts, administrator, "cleo.contributor", project=early)
        assert await rules.executable_items_need_second_reviewer(early.id)
        relaxed = _with_executable(defaults, SelfMerge.ALLOWED, SelfMerge.ALLOWED)
        with pytest.raises(DmwError) as denied:
            await rules.change(principal_of(cleo), early.id, relaxed, reason="Faster.")
        assert denied.value.code is ErrorCode.PERMISSION_DENIED
        with pytest.raises(DmwError) as unchanged:
            await rules.change(admin, early.id, defaults, reason="Same as before.")
        assert unchanged.value.code is ErrorCode.INVALID_VALUE

        changed = await rules.change(
            admin, early.id, relaxed, reason="  We review tools in our weekly meeting.  "
        )
        assert not await rules.executable_items_need_second_reviewer(early.id)
        assert changed.settings == relaxed
        last = changed.last_changes[ProjectRuleName.MERGE_RULES]
        assert (last.actor, last.reason) == (
            administrator.id,
            "We review tools in our weekly meeting.",
        )
        assert changed.last_changes[ProjectRuleName.PUBLISH_TO_RESEARCHSPACE].reason == ""
        # A contributor reads the rules.
        assert (await rules.rules(principal_of(cleo), early.id)).settings == relaxed

        history = await accounts.permission_history.history(admin, early.id, limit=50)
        assert [
            event.settings.changed
            for event in history
            if event.change is PermissionChange.PROJECT_SETTINGS_CHANGED
            and event.settings is not None
        ] == [frozenset(ProjectRuleName), frozenset({ProjectRuleName.MERGE_RULES})]
        # Rule records leave what the fold says people hold alone.
        now = await accounts.permission_history.permissions_at(admin, early.id, clock.now())
        assert now.held[cleo.id] == grants_of(Permission.VIEW, Permission.PROPOSE)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_members_may_create_projects_only_while_everyone_may(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """J-1: "members create projects" is Everyone's "Create projects" (GS-10); switched off,
    the next project a member starts is refused at once."""
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        cleo = await invite_and_accept(accounts, administrator, "cleo.member")
        await create_project(accounts, cleo, "Fictional Ledger")
        view = await accounts.access_lists.installation_list(admin)
        (everyone,) = (
            group.group.id for group in view.access.groups if group.system is SystemGroup.EVERYONE
        )

        await accounts.groups.set_grants(admin, everyone, frozenset(), reason=None)
        with pytest.raises(DmwError) as refused:
            await create_project(accounts, cleo, "Fictional Second Ledger")
        assert refused.value.code is ErrorCode.PROJECT_CREATION_NOT_ALLOWED
        with pytest.raises(DmwError) as not_admin:
            await accounts.installation_settings.history(principal_of(cleo), limit=1)
        assert not_admin.value.code is ErrorCode.PERMISSION_DENIED


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_whoever_reads_a_library_pins_it_into_the_projects_it_admits(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """JD-2: whoever can read a library may pin it into any project while its list of
    pinning projects is off, as it is by default; switched on, only into the listed ones."""
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        library = await create_project(accounts, administrator, "Fictional Library")
        charters = await create_project(accounts, administrator, "Fictional Charters")
        letters = await create_project(accounts, administrator, "Fictional Letters")
        reader = principal_of(
            await invite_and_accept(
                accounts, administrator, "rhea.reader", project=library, role=ProjectRole.READER
            )
        )
        outsider = principal_of(
            await invite_and_accept(accounts, administrator, "otto.outsider", project=charters)
        )
        rules = accounts.project_settings
        assert (await rules.in_force(library.id)).pinning_projects is None

        await rules.require_pinnable(reader, letters.id, [library.id])
        with pytest.raises(DmwError) as unreadable:
            await rules.require_pinnable(outsider, charters.id, [library.id])
        in_force = await rules.in_force(library.id)
        listed = replace(in_force, pinning_projects=frozenset({charters.id}))
        with pytest.raises(DmwError) as not_administrator:
            await rules.change(reader, library.id, listed, reason="Only the charters.")
        changed = await rules.change(admin, library.id, listed, reason="Only the charters.")
        await rules.require_pinnable(reader, charters.id, [library.id])
        with pytest.raises(DmwError) as unlisted:
            await rules.require_pinnable(reader, letters.id, [library.id])

        assert unreadable.value.code is ErrorCode.PERMISSION_DENIED
        assert not_administrator.value.code is ErrorCode.PERMISSION_DENIED
        assert changed.settings.pinning_projects == frozenset({charters.id})
        assert changed.last_changes[ProjectRuleName.PINNING_PROJECTS].reason == (
            "Only the charters."
        )
        assert unlisted.value.code is ErrorCode.PERMISSION_DENIED
        assert unlisted.value.details["rule"] == ProjectRuleName.PINNING_PROJECTS.value
        assert unlisted.value.details["library"] == str(library.id)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_only_people_a_group_lets_use_the_server_keys_use_them(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """MA-C4 (Johannes, 2026-10-28): "only users that were added in the project settings to a
    group of people who are allowed to use paid server tokens … can use the Server"; everyone
    else runs on their own connector. GS-4: only holders of "Manage server keys and budgets"
    switch that on for a group, with a reason (Q-SK-1); switched off, it counts at once."""
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        letters = await create_project(accounts, administrator, "Fictional Letters")
        charters = await create_project(accounts, administrator, "Fictional Charters")
        lead = principal_of(
            await invite_and_accept(
                accounts,
                administrator,
                "lena.lead",
                project=letters,
                role=ProjectRole.PROJECT_ADMINISTRATOR,
            )
        )
        paid = principal_of(
            await invite_and_accept(accounts, administrator, "pia.paid", project=letters)
        )
        unpaid = principal_of(
            await invite_and_accept(accounts, administrator, "udo.unpaid", project=letters)
        )
        group = await accounts.groups.create(
            lead,
            GroupName("Fictional key users"),
            project_id=letters.id,
            parent_id=None,
            grants=frozenset(),
        )
        await accounts.group_members.add_member(lead, group.id, paid.user_id)
        users = accounts.server_key_users
        keys = grants_of(Permission.SERVER_KEYS)

        with pytest.raises(DmwError) as not_a_key_manager:
            await accounts.groups.set_grants(
                lead, group.id, keys, reason="Fictional: the key users."
            )
        assert not await users.may_use(paid.user_id, letters.id)
        await accounts.groups.set_grants(
            admin, group.id, keys, reason="Fictional: the research group's key users."
        )

        assert not_a_key_manager.value.code is ErrorCode.PERMISSION_DENIED
        assert await users.may_use(paid.user_id, letters.id)
        assert not await users.may_use(unpaid.user_id, letters.id)
        assert not await users.may_use(paid.user_id, charters.id)
        assert not await users.may_use(admin.user_id, letters.id)
        assert await users.everyone() == frozenset({paid.user_id})

        await accounts.groups.set_grants(admin, group.id, frozenset(), reason=None)

        assert not await users.may_use(paid.user_id, letters.id)
        assert await users.everyone() == frozenset()


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_only_releases_change_the_installations_core(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """ADR-0037 (Johannes, 2026-10-27): people may only read the project "DMW"; the
    installation installs the core there without a second reviewer, and in no other
    project."""
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        installation = await accounts.installation.principal()
        core = ProjectResource(await accounts.installation.own_dmw_project(None))
        letters = await create_project(accounts, administrator, "Fictional Letters")
        await invite_and_accept(accounts, administrator, "cleo.contributor", project=letters)

        assert await accounts.access.can(admin, Action.READ_PROJECT, core)
        for action in (Action.PROPOSE_CHANGE, Action.MANAGE_MEMBERS, Action.COMMENT):
            assert not await accounts.access.can(admin, action, core)
        assert await accounts.access.can(installation, Action.PROPOSE_CHANGE, core)
        # Not even an administrator's invitation into one of its groups brings anyone in.
        core_readers = await project_group(
            accounts, administrator, core.project_id, SystemGroup.READERS
        )
        with pytest.raises(DmwError) as invited:
            await accounts.invitations.invite(
                admin,
                InvitationTerms(
                    email=email("ivo.new"),
                    account_role=AccountRole.ADMINISTRATOR,
                    groups=frozenset({core_readers}),
                ),
            )
        assert invited.value.code is ErrorCode.PERMISSION_DENIED

        rules = accounts.project_settings
        assert not await rules.executable_items_need_second_reviewer(
            core.project_id, installation.user_id
        )
        assert await rules.executable_items_need_second_reviewer(letters.id, installation.user_id)


def test_a_record_made_before_the_new_member_group_existed_reads_as_readers(
    tmp_path: Path,
) -> None:
    # Spec: an existing project without the setting behaves as Readers, with no data step on
    # deploy (the live database is permanent): its records lack the field.
    stored = ProjectSettingsDocument.of(_shipped_project_defaults(tmp_path)).model_dump(mode="json")
    del stored["new_member_group"]
    assert ProjectSettingsDocument.model_validate(stored).domain().new_member_group is None


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_new_members_join_readers_until_the_project_chooses_one_of_its_groups(
    tmp_path: Path, clock: ControlledClock
) -> None:
    # Spec: Johannes, 17 Nov 09:07: the group a new join link presets "should be comfigurable by
    # the project … join links being reader by default makese sense b4 any adjustments".
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        project = await create_project(accounts, administrator, "Fictional Charters")
        other = await create_project(accounts, administrator, "Fictional Letters")
        rules = accounts.project_settings
        current = (await rules.rules(admin, project.id)).settings
        assert current.new_member_group is None

        contributors = await project_group(
            accounts, administrator, project.id, SystemGroup.CONTRIBUTORS
        )
        changed = await rules.change(
            admin, project.id, replace(current, new_member_group=contributors), reason="A seminar."
        )
        assert changed.settings.new_member_group == contributors
        assert changed.last_changes[ProjectRuleName.NEW_MEMBER_GROUP].reason == "A seminar."

        elsewhere = await project_group(accounts, administrator, other.id, SystemGroup.READERS)
        with pytest.raises(DmwError) as foreign:
            await rules.change(
                admin, project.id, replace(current, new_member_group=elsewhere), reason="Wrong."
            )
        assert foreign.value.code is ErrorCode.INVALID_VALUE

        # A chosen group deleted since reads as the Readers; the other rules still change.
        seminar = await accounts.groups.create(
            admin,
            GroupName("Fictional seminar"),
            project_id=project.id,
            parent_id=None,
            grants=grants_of(Permission.VIEW),
        )
        chose = await rules.change(
            admin, project.id, replace(current, new_member_group=seminar.id), reason="Seminar."
        )
        await accounts.groups.delete(admin, seminar.id)
        skills = not chose.settings.personal_skills_in_shared_threads
        kept = await rules.change(
            admin,
            project.id,
            replace(chose.settings, personal_skills_in_shared_threads=skills),
            reason="Skills.",
        )
        assert kept.settings.new_member_group == seminar.id

        # The rules a new project starts with name no group: it has none yet.
        [first_start] = await accounts.installation_settings.history(admin, limit=10)
        new_projects = replace(first_start.settings.new_projects, new_member_group=contributors)
        with pytest.raises(DmwError) as installation:
            await accounts.installation_settings.change(
                admin, replace(first_start.settings, new_projects=new_projects), reason="No."
            )
        assert installation.value.code is ErrorCode.INVALID_VALUE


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
    it. The deletion writes what it wrote before 18 Nov, so a project whose group went before
    the deploy holds the same records and reads the same, with no data step."""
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
        assert (await rules.rules(admin, project.id)).settings.new_member_group == transcribers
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
