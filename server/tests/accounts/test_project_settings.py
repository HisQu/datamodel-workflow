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
    InvitedMembership,
    MergeRule,
    PermissionChange,
    ProjectRole,
    ProjectRuleName,
    ProjectSettings,
)
from dmw.accounts.domain.permissions import Action, ProjectResource
from dmw.accounts.domain.project_settings import executable_items_need_second_reviewer
from dmw.kernel.config import ChangeKind, SelfMerge
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.signup_support import signup_accounts
from tests.accounts.support import (
    create_project,
    email,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.accounts import AccountsModule, InstallationSettings, Principal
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
    assert defaults.new_member_role is ProjectRole.CONTRIBUTOR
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
        assert changed.last_changes[ProjectRuleName.NEW_MEMBER_ROLE].reason == ""
        # A contributor reads the rules.
        assert (await rules.rules(principal_of(cleo), early.id)).settings == relaxed

        history = await accounts.permission_history.history(admin, early.id, limit=50)
        assert [
            event.settings.changed
            for event in history
            if event.change is PermissionChange.PROJECT_SETTINGS_CHANGED
            and event.settings is not None
        ] == [frozenset(ProjectRuleName), frozenset({ProjectRuleName.MERGE_RULES})]
        # Rule records leave the roles of the fold alone.
        now = await accounts.permission_history.permissions_at(admin, early.id, clock.now())
        assert now.roles[cleo.id] is ProjectRole.CONTRIBUTOR


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_members_may_create_projects_only_as_the_installation_now_allows(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        [first_start] = await accounts.installation_settings.history(admin, limit=1)
        cleo = await invite_and_accept(accounts, administrator, "cleo.member")
        await create_project(accounts, cleo, "Fictional Ledger")

        await accounts.installation_settings.change(
            admin,
            replace(first_start.settings, members_create_projects=False),
            reason="Projects are set up by the office.",
        )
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
async def test_only_members_of_a_named_approved_group_use_the_server_keys(
    tmp_path: Path, clock: ControlledClock
) -> None:
    """MA-C4 (Johannes, 2026-10-28): a project's rule names the groups whose members may run
    agent turns on the server's paid API keys; everyone else runs on their own connector.
    Q-SK-1 ("Just follow industry leading standards"): account administrators approve which
    groups may; a project administrator names only those, and a withdrawn approval counts at
    once."""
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
            admin, GroupName("Fictional key users"), project_id=None, parent_id=None
        )
        own = await accounts.groups.create(
            admin, GroupName("Fictional letters group"), project_id=letters.id, parent_id=None
        )
        await accounts.groups.add_member(admin, group.id, paid.user_id)
        users = accounts.server_key_users
        rules = accounts.project_settings
        installation = accounts.installation_settings
        in_force = await rules.in_force(letters.id)
        naming = replace(in_force, server_key_groups=frozenset({group.id}))
        assert in_force.server_key_groups == frozenset()

        with pytest.raises(DmwError) as unapproved:
            await rules.change(lead, letters.id, naming, reason="Fictional: the key users.")
        with pytest.raises(DmwError) as project_group:
            await installation.change(
                admin,
                replace(await _installed(accounts, admin), server_key_groups=frozenset({own.id})),
                reason="Fictional: a project's group.",
            )
        await installation.change(
            admin,
            replace(await _installed(accounts, admin), server_key_groups=frozenset({group.id})),
            reason="Fictional: the research group's key users.",
        )
        changed = await rules.change(lead, letters.id, naming, reason="Fictional: the key users.")

        assert unapproved.value.code is ErrorCode.INVALID_VALUE
        assert unapproved.value.details["rule"] == "approved_group"
        assert project_group.value.code is ErrorCode.INVALID_VALUE
        assert changed.last_changes[ProjectRuleName.SERVER_KEY_GROUPS].reason == (
            "Fictional: the key users."
        )
        assert await users.may_use(paid.user_id, letters.id)
        assert not await users.may_use(unpaid.user_id, letters.id)
        assert not await users.may_use(paid.user_id, charters.id)
        assert not await users.may_use(admin.user_id, letters.id)
        assert await users.everyone() == frozenset({paid.user_id})

        await installation.change(
            admin,
            replace(await _installed(accounts, admin), server_key_groups=frozenset()),
            reason="Fictional: approval withdrawn.",
        )

        assert not await users.may_use(paid.user_id, letters.id)
        assert await users.everyone() == frozenset()


async def _installed(accounts: AccountsModule, administrator: Principal) -> InstallationSettings:
    records = await accounts.installation_settings.history(administrator, limit=1)
    return records[-1].settings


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
        # Not even an administrator's invitation brings a member into it.
        with pytest.raises(DmwError) as invited:
            await accounts.invitations.invite(
                admin,
                InvitationTerms(
                    email=email("ivo.new"),
                    account_role=AccountRole.ADMINISTRATOR,
                    membership=InvitedMembership(core.project_id, ProjectRole.READER),
                ),
            )
        assert invited.value.code is ErrorCode.PERMISSION_DENIED

        rules = accounts.project_settings
        assert not await rules.executable_items_need_second_reviewer(
            core.project_id, installation.user_id
        )
        assert await rules.executable_items_need_second_reviewer(letters.id, installation.user_id)
