"""The installation's settings and a project's rules (accounts.md ST-1, ST-2): the
four-eyes fact from the merge rules, the first start's record from the configuration, a
new project's first rules from the installation's defaults, and changes with a reason.
Fictional people only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    InstallationSettingName,
    MergeRule,
    PermissionChange,
    ProjectRole,
    ProjectRuleName,
    ProjectSettings,
)
from dmw.accounts.domain.project_settings import executable_items_need_second_reviewer
from dmw.kernel.config import ChangeKind, SelfMerge
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.signup_support import signup_accounts
from tests.accounts.support import (
    create_project,
    invite_and_accept,
    principal_of,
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
